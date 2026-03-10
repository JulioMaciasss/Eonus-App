-- MySQL dump 10.13  Distrib 8.0.44, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: eonusbase
-- ------------------------------------------------------
-- Server version	8.0.44

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `clientes`
--

DROP TABLE IF EXISTS `clientes`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `clientes` (
  `idclientes` int unsigned NOT NULL AUTO_INCREMENT,
  `nombre_fiscal` varchar(100) NOT NULL,
  `cif` varchar(45) NOT NULL,
  `direccion` varchar(500) NOT NULL,
  `sector` varchar(45) NOT NULL,
  `tamano_empresa` enum('Pequeña','Mediana','Grande') NOT NULL DEFAULT 'Pequeña',
  `fecha_alta` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `nombre_cliente` varchar(100) NOT NULL,
  `email_empresa` varchar(255) NOT NULL,
  `CA` enum('Andalucía','Aragón','Asturias','Baleares','Canarias','Cantabria','Castilla-La Mancha','Castilla y León','Cataluña','Comunidad Valenciana','Extremadura','Galicia','Madrid','Murcia','Navarra','País Vasco','La Rioja','Ceuta','Melilla') NOT NULL,
  `CP` varchar(45) NOT NULL,
  PRIMARY KEY (`idclientes`),
  UNIQUE KEY `idclientes_UNIQUE` (`idclientes`),
  UNIQUE KEY `cif_UNIQUE` (`cif`),
  UNIQUE KEY `email_empresa_UNIQUE` (`email_empresa`)
) ENGINE=InnoDB AUTO_INCREMENT=14 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `clientes`
--

LOCK TABLES `clientes` WRITE;
/*!40000 ALTER TABLE `clientes` DISABLE KEYS */;
INSERT INTO `clientes` VALUES (13,'qwe','CIFEMPRESA','CALLE GABRIEL GARCIA MARQUEZ 7 5ºD','asda','Mediana','2026-01-13 19:14:16','frute','juliomacias12.jm@gmail.com','Navarra','29660');
/*!40000 ALTER TABLE `clientes` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `facturas`
--

DROP TABLE IF EXISTS `facturas`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `facturas` (
  `idfacturas` int unsigned NOT NULL AUTO_INCREMENT,
  `idproyecto` int unsigned DEFAULT NULL,
  `tipo` tinyint(1) NOT NULL COMMENT '1-Ingreso, 2-Gasto',
  `num_refFactura` varchar(100) NOT NULL,
  `concepto_Fact` varchar(100) NOT NULL,
  `precio_total` decimal(10,2) NOT NULL,
  `fecha_emision` date NOT NULL,
  `archivo_pdf` varchar(255) DEFAULT NULL COMMENT 'path del file',
  PRIMARY KEY (`idfacturas`),
  UNIQUE KEY `num_refFactura_UNIQUE` (`num_refFactura`),
  KEY `fk_idproyecto_idx` (`idproyecto`),
  CONSTRAINT `fk_idproyecto` FOREIGN KEY (`idproyecto`) REFERENCES `proyectos` (`idproyectos`)
) ENGINE=InnoDB AUTO_INCREMENT=15 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `facturas`
--

LOCK TABLES `facturas` WRITE;
/*!40000 ALTER TABLE `facturas` DISABLE KEYS */;
INSERT INTO `facturas` VALUES (13,NULL,0,'89832','Factura de frutas',3.00,'2026-01-06',NULL),(14,NULL,1,'27','wqd',2.00,'2026-01-14',NULL);
/*!40000 ALTER TABLE `facturas` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `modulos`
--

DROP TABLE IF EXISTS `modulos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `modulos` (
  `id_modulo` int unsigned NOT NULL AUTO_INCREMENT,
  `modulo` varchar(45) NOT NULL,
  `description` mediumtext,
  PRIMARY KEY (`id_modulo`),
  UNIQUE KEY `idmodulos_UNIQUE` (`id_modulo`),
  UNIQUE KEY `modulo_UNIQUE` (`modulo`)
) ENGINE=InnoDB AUTO_INCREMENT=13 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `modulos`
--

LOCK TABLES `modulos` WRITE;
/*!40000 ALTER TABLE `modulos` DISABLE KEYS */;
INSERT INTO `modulos` VALUES (8,'Chat bot ','sad'),(9,'pepe','ajskdjaksdja'),(10,'Mandarina','pequeña naranja'),(11,'dise','sad'),(12,'disejkj','kjaskdf');
/*!40000 ALTER TABLE `modulos` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `proyect_modulo`
--

DROP TABLE IF EXISTS `proyect_modulo`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `proyect_modulo` (
  `id_asignacion` int NOT NULL AUTO_INCREMENT,
  `id_proyecto` int unsigned NOT NULL,
  `idmod` int unsigned NOT NULL,
  `startDate` datetime NOT NULL,
  `endDate` datetime DEFAULT NULL,
  `coste_variable` decimal(10,2) DEFAULT NULL,
  PRIMARY KEY (`id_asignacion`),
  UNIQUE KEY `id_asignacion_UNIQUE` (`id_asignacion`),
  KEY `idmod` (`idmod`),
  KEY `idx_proyecto_normal` (`id_proyecto`),
  KEY `idx_modulo_normal` (`idmod`),
  CONSTRAINT `fk_idmodulo` FOREIGN KEY (`idmod`) REFERENCES `modulos` (`id_modulo`),
  CONSTRAINT `fk_idproyect` FOREIGN KEY (`id_proyecto`) REFERENCES `proyectos` (`idproyectos`)
) ENGINE=InnoDB AUTO_INCREMENT=26 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `proyect_modulo`
--

LOCK TABLES `proyect_modulo` WRITE;
/*!40000 ALTER TABLE `proyect_modulo` DISABLE KEYS */;
/*!40000 ALTER TABLE `proyect_modulo` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `proyectos`
--

DROP TABLE IF EXISTS `proyectos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `proyectos` (
  `idproyectos` int unsigned NOT NULL AUTO_INCREMENT,
  `idcliente` int unsigned NOT NULL,
  `tipoProyecto` varchar(255) NOT NULL,
  `estado` tinyint(1) DEFAULT '1' COMMENT '1- sin empezar, 2-en proceso,3-hecho',
  `fecha_inicio` date NOT NULL,
  `fecha_fin` date DEFAULT NULL COMMENT 'puede ser estimada',
  `horas_dedicadas` int DEFAULT '0',
  PRIMARY KEY (`idproyectos`),
  KEY `fk_idcliente_idx` (`idcliente`),
  CONSTRAINT `fk_clienteidpr` FOREIGN KEY (`idcliente`) REFERENCES `clientes` (`idclientes`)
) ENGINE=InnoDB AUTO_INCREMENT=16 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `proyectos`
--

LOCK TABLES `proyectos` WRITE;
/*!40000 ALTER TABLE `proyectos` DISABLE KEYS */;
INSERT INTO `proyectos` VALUES (15,13,'Chat bot',1,'2026-01-28',NULL,0);
/*!40000 ALTER TABLE `proyectos` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `usuarios`
--

DROP TABLE IF EXISTS `usuarios`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `usuarios` (
  `idusuarios` int unsigned NOT NULL AUTO_INCREMENT,
  `idcliente` int unsigned DEFAULT NULL,
  `nombre_usu` varchar(45) NOT NULL,
  `email` varchar(45) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `admin` tinyint NOT NULL DEFAULT '0',
  PRIMARY KEY (`idusuarios`),
  UNIQUE KEY `nombre_usu_UNIQUE` (`nombre_usu`),
  UNIQUE KEY `idusuarios_UNIQUE` (`idusuarios`),
  UNIQUE KEY `email_UNIQUE` (`email`),
  KEY `fk_idcliente_idx` (`idcliente`),
  CONSTRAINT `fk_idclienteus` FOREIGN KEY (`idcliente`) REFERENCES `clientes` (`idclientes`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `usuarios`
--

LOCK TABLES `usuarios` WRITE;
/*!40000 ALTER TABLE `usuarios` DISABLE KEYS */;
INSERT INTO `usuarios` VALUES (1,NULL,'Julio','juliomacias12.jm@gmail.com','julio1234',0),(2,NULL,'pepe','pepe@gmail.com','SoyPepe1234.',0),(3,NULL,'manolo','adedqo@amd','SoyPepe1234.',0),(4,NULL,'martisgg','gameznortesm@gmail.com','marta123',0),(5,NULL,'ki','ki@ads','1234',0),(6,NULL,'qwe','pepe@s','1234',0);
/*!40000 ALTER TABLE `usuarios` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-01-13 21:30:07
